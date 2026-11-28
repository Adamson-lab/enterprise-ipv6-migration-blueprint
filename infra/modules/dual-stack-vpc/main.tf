variable "segment_id" {
  type = string
}

variable "ipv6_prefix" {
  type = string
}

output "segment_summary" {
  value = "${var.segment_id}:${var.ipv6_prefix}"
}
